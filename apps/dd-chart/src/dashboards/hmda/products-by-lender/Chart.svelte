<script lang="ts">
  import { fade } from "svelte/transition";
  import { prefersReducedMotion } from "svelte/motion";
  import { ink } from "../../../palette";
  import { isLenderKind, LENDER_KIND_ORDER, LENDER_KINDS } from "../data";
  import { formatCompact, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing, type Fact } from "../ui";
  import { BAR, layout, LINE, PAD, type Link, type Node } from "./flows";
  import { count, DIMS, type Cut, type Products } from "./model";

  // Parallel sets: hovering a ribbon or a node, or stepping through the nodes with the arrow keys,
  // names it; changing the cut fades the new layout in, as its ribbons change topology.
  let { products, cut }: { products: Products; cut: Cut } = $props();

  const uid = $props.id();
  let width = $state(0);
  const wide = $derived(width >= 640);
  const height = $derived(wide ? 480 : 420);
  const flows = $derived(layout(products.cells, cut, { width, height, wide }));

  /** The key of the node or ribbon the pointer or keyboard is on. */
  let at = $state<string>();
  let pointer = $state({ x: 0, y: 0 });
  const node = $derived(flows.nodes.find((n) => n.key === at));
  const link = $derived(flows.links.find((l) => l.key === at));
  const opacity = (l: Link): number =>
    node === undefined && link === undefined
      ? 0.75
      : l === link || l.source === node || l.target === node
        ? 0.95
        : 0.15;

  const [middle, last] = $derived(cut.dims);

  const fill = (n: Node): string =>
    n.id === "unknown"
      ? `url(#${uid}-hatch)`
      : isLenderKind(n.id)
        ? LENDER_KINDS[n.id].fill
        : ink.tinted;
  const pct = (f: number): string => formatPercent(f, f < 0.1 ? 1 : 0);
  /** A value's name run on in a sentence: lower case, but for FHA, VA and USDA. */
  const lower = (s: string): string => s.replace(/^[A-Z](?![A-Z])/, (a) => a.toLowerCase());

  const nodeFacts = (n: Node): readonly Fact[] => [
    { label: "Loans", value: formatCompact(n.loans), strong: true },
    {
      label: "Of all loans",
      value: pct(n.loans / count(products.cells).loans),
    },
    ...(n.dim === "kind" ? [] : LENDER_KIND_ORDER).map((kind) => ({
      label: LENDER_KINDS[kind].plural,
      colour: LENDER_KINDS[kind].fill,
      value: formatCompact(n.byKind[kind]),
      aside: pct(n.byKind[kind] / n.loans),
    })),
  ];
  const linkFacts = ({ kind, source, target, loans, path }: Link): readonly Fact[] => [
    { label: "Loans", value: formatCompact(loans), strong: true },
    {
      label: source.dim === "kind" ? "Of their loans" : `Of their ${lower(source.label)} loans`,
      value: pct(loans / source.byKind[kind]),
    },
    source.dim === "kind"
      ? { label: `Of all ${lower(target.label)} loans`, value: pct(loans / target.loans) }
      : { label: "Of all lenders on this path", value: pct(loans / path) },
  ];

  const STEPS: Partial<Record<string, number>> = {
    ArrowDown: 1,
    ArrowRight: 1,
    ArrowUp: -1,
    ArrowLeft: -1,
    Home: -Infinity,
    End: Infinity,
  };
  const index = $derived(flows.nodes.findIndex((n) => n.key === at));
  function onkeydown(e: KeyboardEvent) {
    const step = STEPS[e.key];
    if (step === undefined) return;
    e.preventDefault();
    at = flows.nodes[Math.max(0, Math.min(flows.nodes.length - 1, index + step))]?.key;
  }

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
      aria-label="Loans originated in {products.year}, from lender type through {DIMS[middle]
        .label} to {DIMS[last]
        .label}: the arrow keys step through the bars, column by column, top to bottom"
      aria-valuemin={0}
      aria-valuemax={flows.nodes.length - 1}
      aria-valuenow={Math.max(0, index)}
      aria-valuetext={node === undefined
        ? "No bar chosen"
        : `${node.label}: ${nodeFacts(node)
            .map((f) => `${f.label} ${f.value}${f.aside === undefined ? "" : `, ${f.aside}`}`)
            .join("; ")}`}
      class={FOCUS}
      {onkeydown}
      {...pointing(
        () => (at = undefined),
        (e) => {
          const box = e.currentTarget.getBoundingClientRect();
          pointer = { x: e.clientX - box.left, y: e.clientY - box.top };
          at = e.target instanceof SVGElement ? e.target.dataset["key"] : undefined;
        },
      )}
    >
      <defs>
        <pattern
          id="{uid}-hatch"
          width="4"
          height="4"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(45)"
        >
          <rect width="4" height="4" fill={ink.hollow} />
          <line x1="0" y1="0" x2="0" y2="4" stroke={ink.primary} stroke-width="1.6" />
        </pattern>
      </defs>
      {#key cut}
        <g in:fade={{ duration: prefersReducedMotion.current ? 0 : 250 }}>
          {#each flows.heads as head, i (i)}
            <text
              x={head.x}
              y={12}
              text-anchor={i === 0 ? "end" : "start"}
              class="axis-title"
              pointer-events="none">{head.text}</text
            >
          {/each}
          <!-- A thin gap parts the ribbons, but for those so thin that it would hide their colour. -->
          {#each flows.links as l (l.key)}
            <path
              data-key={l.key}
              d={l.d}
              fill={LENDER_KINDS[l.kind].fill}
              stroke={l.h < 2 ? LENDER_KINDS[l.kind].fill : ink.surface}
              stroke-width="0.5"
              opacity={opacity(l)}
            />
          {/each}
          {#each flows.nodes as n (n.key)}
            <rect
              x={n.x}
              y={n.y}
              width={BAR}
              height={Math.max(n.h, 1.5)}
              fill={fill(n)}
              stroke={n === node ? ink.primary : "none"}
              stroke-width="2"
            />
            <rect
              data-key={n.key}
              x={n.x - 4}
              y={n.y - PAD / 2}
              width={BAR + 8}
              height={n.h + PAD}
              fill="transparent"
            />
          {/each}
          {#each flows.nodes as n (n.key)}
            {@const x = n.dim === "kind" ? n.x - 6 : n.x + BAR + 6}
            <text
              y={n.labelY - ((n.lines.length - 1) * LINE) / 2}
              dy="0.32em"
              text-anchor={n.dim === "kind" ? "end" : "start"}
              class={["mark-label", n.dim === middle && "on-fill"]}
              fill={ink.primary}
              pointer-events="none"
            >
              {#each n.lines as line, i (i)}
                <tspan {x} dy={i === 0 ? undefined : LINE}>{line}</tspan>
              {/each}
              {#if wide}
                <tspan fill={ink.tinted} dx="6">{formatCompact(n.loans)}</tspan>
              {/if}
            </text>
          {/each}
        </g>
      {/key}
    </svg>
    {#if link}
      {@const { kind, source, target } = link}
      <Tip
        {...beside(pointer.x, width, 16)}
        top={tipTop(pointer.y)}
        title="{source.dim === 'kind'
          ? ''
          : `${LENDER_KINDS[kind].plural}: `}{source.label} → {target.label}"
        facts={linkFacts(link)}
      />
    {:else if node}
      <Tip
        {...beside(node.x + BAR / 2, width, BAR + 6)}
        top={tipTop(node.y + node.h / 2)}
        title={node.label}
        sub={node.gloss}
        facts={nodeFacts(node)}
      />
    {/if}
  {/if}
</div>
