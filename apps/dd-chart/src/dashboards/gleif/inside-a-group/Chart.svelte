<script lang="ts">
  // One group as a tree: a dot an entity, those with nothing under them close round the one they
  // hang from, and those with something under them joined to it by a line. layout.ts places the dots,
  // labels.ts the names; the pointer takes the nearest dot, as on a phone a dot is 3 px.
  import { fade } from "svelte/transition";
  import { prefersReducedMotion } from "svelte/motion";
  import { ink, labelInk } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { formatCount } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { GROUPS, type GroupChoice, type GroupId } from "./groups";
  import { place, type Wanted } from "./labels";
  import { layout, type Dot } from "./layout";
  import { PLACES, TIES, wayUp, type Entity, type Group } from "./load";
  import Picker from "./Picker.svelte";
  import { countryOf, inSentence, inWords, reading } from "./words";

  let {
    groups,
    group,
    picked = $bindable(),
  }: { groups: readonly Group[]; group: Group; picked: GroupId } = $props();

  const KEY = $derived<readonly KeyItem[]>([
    { ...PLACES.head, gloss: `${group.head.name}: every other entity hangs from it` },
    {
      ...PLACES.home,
      gloss: `Formed under the law of ${inSentence(group.head.country)}, and not a fund`,
    },
    {
      ...PLACES.abroad,
      gloss: `Formed under the law of any country but ${inSentence(group.head.country)}, and not a fund`,
    },
    { ...PLACES.fund, gloss: "A fund, an umbrella fund or a sub-fund, in any country" },
  ]);

  let width = $state(0);
  const wide = $derived(width >= 700);
  const height = $derived(wide ? 560 : 460);
  /** Room round the dots for the names at the edge. */
  const pad = $derived(wide ? { x: 16, y: 26 } : { x: 8, y: 24 });
  /** In steps, so that a window being resized does not lay the group out again at every px. */
  const aspect = $derived(Math.round((10 * (width - 2 * pad.x)) / (height - 2 * pad.y)) / 10);
  const plan = $derived(layout(group.head, Math.max(0.5, aspect)));
  /** Px a unit: what fits, but not so much that a small group swells. */
  const k = $derived(
    Math.min(
      (width - 2 * pad.x) / (plan.right - plan.left),
      (height - 2 * pad.y) / (plan.bottom - plan.top),
      wide ? 23 : 15,
    ),
  );
  const dots = $derived(
    plan.dots.map((d) => ({
      ...d,
      x: width / 2 + (d.x - (plan.left + plan.right) / 2) * k,
      y: height / 2 + (d.y - (plan.top + plan.bottom) / 2) * k,
      r: d.r * k,
      disc: d.disc * k,
      hub: d.entity.children.length > 0,
    })),
  );
  const byLei = $derived(new Map(dots.map((d) => [d.entity.lei, d])));
  /** The line from an entity to the one above it. */
  const line = (d: Dot) => {
    const up = byLei.get(d.entity.above?.entity.lei ?? "");
    return up === undefined ? [] : [{ lei: d.entity.lei, x1: up.x, y1: up.y, x2: d.x, y2: d.y }];
  };
  const hubs = $derived(dots.filter((d) => d.hub));
  const leaves = $derived(dots.filter((d) => !d.hub));
  const lines = $derived(hubs.flatMap(line));
  /** The longest way down, where there is more than a step of it. */
  const chain = $derived(
    group.levels < 3 ? [] : group.chain.flatMap((e) => byLei.get(e.lei) ?? []),
  );

  const names = $derived.by(() => {
    const choice: GroupChoice | undefined = GROUPS.find((g) => g.id === group.id);
    if (choice === undefined) return [];
    const end = chain.at(-1);
    const deepest =
      choice.deepest[0] === end?.entity.lei ? choice.deepest[1] : (end?.entity.name ?? "");
    const deep: Wanted[] =
      end === undefined
        ? []
        : [
            {
              id: "deepest",
              lines: [
                ...(wide
                  ? [`Level ${inWords(group.levels)}: ${deepest}`]
                  : [`Level ${inWords(group.levels)}:`, deepest]),
                countryOf(end.entity),
              ],
              x: end.x,
              y: end.y,
              r: end.disc,
              core: end.r,
              must: true,
            },
          ];
    const known = choice.names.flatMap(([lei, name]): Wanted[] => {
      const dot = byLei.get(lei);
      if (dot === undefined) return [];
      const text = name.replace("{n}", formatCount(dot.entity.children.length));
      return [
        {
          id: lei,
          lines: text.split(": "),
          x: dot.x,
          y: dot.y,
          r: dot.disc,
          core: dot.r,
          must: lei === group.head.lei,
        },
      ];
    });
    return place(
      [...known.slice(0, 1), ...deep, ...known.slice(1)],
      {
        width,
        height,
        dots,
        lines: lines.map((l) => ({ ...l, heavy: chain.some((d) => d.entity.lei === l.lei) })),
      },
      wide ? 10 : 6,
    );
  });

  /** The entity under the pointer, or chosen by the keyboard or a tap. */
  let active = $state.raw<Entity>();
  const lit = $derived.by(() => {
    const dot = byLei.get(active?.lei ?? "");
    if (dot === undefined) return undefined;
    const { entity } = dot;
    const up = wayUp(entity);
    const below = [...entity.children];
    for (const child of below) below.push(...child.children);
    const { above, children, under, level, status } = entity;
    const rows: readonly TipRow[] = [
      ...(above === undefined ? [] : [{ label: `${TIES[above.tie].says} ${above.entity.name}` }]),
      ...(above === undefined
        ? []
        : [{ label: "Level", value: `${formatCount(level)} of ${formatCount(group.levels)}` }]),
      ...(children.length === 0
        ? []
        : [{ label: "Directly under it", value: formatCount(children.length) }]),
      ...(under === children.length
        ? []
        : [{ label: "Under it at any level", value: formatCount(under) }]),
      {
        label: "Its LEI",
        value: status === "ISSUED" ? "Current" : status === "LAPSED" ? "Lapsed" : "Other",
      },
    ];
    return {
      dot,
      rows,
      way: up
        .slice(0, -1)
        .flatMap((e) => byLei.get(e.lei) ?? [])
        .flatMap(line),
      branch: below.flatMap((e) => byLei.get(e.lei) ?? []).flatMap(line),
      dots: [...up, ...below].flatMap((e) => byLei.get(e.lei) ?? []),
    };
  });

  let box = $state<HTMLElement>();
  /** What was chosen before a touch began, to give back if the touch turns out to be a scroll. */
  let held: Entity | undefined;
  const clear = () => (active = undefined);

  /** The dot nearest the pointer, by its edge, if there is one within reach. */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left, e.clientY - bounds.top];
    let best = e.pointerType === "mouse" ? 14 : 22;
    let found: Entity | undefined;
    for (const d of dots) {
      const off = Math.hypot(d.x - x, d.y - y) - d.r;
      if (off < best) [best, found] = [off, d.entity];
    }
    active = found;
  }
  function onpointerdown(e: PointerEvent) {
    held = active;
    point(e);
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) clear();
  }
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && active !== undefined) {
      clear();
      e.preventDefault();
      return;
    }
    const at = byLei.get(active?.lei ?? "")?.entity;
    const siblings = at?.above?.entity.children ?? [];
    const i = siblings.findIndex((s) => s.lei === at?.lei);
    const to: Partial<Record<string, Entity | undefined>> = {
      ArrowUp: at?.above?.entity,
      ArrowDown: at?.children[0],
      ArrowLeft: siblings[i - 1],
      ArrowRight: siblings[i + 1],
      Home: group.head,
    };
    if (!Object.hasOwn(to, e.key)) return;
    e.preventDefault();
    active = to[e.key] ?? at ?? group.head;
  }
  /**
   * The tooltip goes beside its dot, or, where that would hide the line up to the parent and always
   * on a phone, where it is as wide as the chart, under or over it: away from the parent, if there is room.
   */
  const tipY = (d: Dot): number => {
    const [up] = line(d);
    // It opens to the right where some 300 px are free there, else to the left.
    const right = d.x + 300 <= width;
    if (wide && (up === undefined || (right ? up.x1 <= d.x : up.x1 >= d.x))) return d.y;
    const below = up === undefined || up.y1 <= d.y;
    return d.y + ((below ? d.y + 150 <= height : d.y < 150) ? 84 : -84);
  };
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

{#snippet circles(shown: readonly Dot[])}
  {#each shown as { entity, x, y, r } (entity.lei)}
    <circle
      cx={x}
      cy={y}
      {r}
      fill={PLACES[entity.place].colour}
      stroke={entity.children.length > 0 ? ink.surface : "none"}
    />
  {/each}
{/snippet}

<div class="font-chart space-y-3">
  <Picker {groups} bind:value={picked} />
  <p class="text-sm" aria-live="polite">{reading(group)}</p>
  <Key label="What an entity is to the group" items={KEY} mark="dot" />

  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="tree"
    aria-label="{group.label}: {formatCount(group.entities.length)} entities on {inWords(
      group.levels,
    )} levels under {group.head
      .name}. The up arrow goes to the entity above, the down arrow to the first under it, left and right to its neighbours; the table view has every entity."
    tabindex="0"
    {onpointerdown}
    onpointermove={point}
    onpointercancel={() => (active = held)}
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") clear();
    }}
    {onkeydown}
    onblur={clear}
  >
    {#if width > 0}
      <svg {width} {height} class="block overflow-hidden" aria-hidden="true">
        {#key group.id}
          <g in:fade={{ duration: prefersReducedMotion.current ? 0 : 250 }}>
            <g opacity={lit === undefined ? 1 : 0.25}>
              {#each lines as l (l.lei)}
                <line x1={l.x1} y1={l.y1} x2={l.x2} y2={l.y2} stroke={ink.mixed} />
              {/each}
              {@render circles(leaves)}
              <!-- Over the leaves it passes, with a rim to part it from them. -->
              {#each chain.flatMap(line) as l (l.lei)}
                <line
                  x1={l.x1}
                  y1={l.y1}
                  x2={l.x2}
                  y2={l.y2}
                  stroke={ink.surface}
                  stroke-width={wide ? 5 : 4}
                />
                <line
                  x1={l.x1}
                  y1={l.y1}
                  x2={l.x2}
                  y2={l.y2}
                  stroke={ink.primary}
                  stroke-width="2.5"
                />
              {/each}
              {@render circles(hubs)}
              {@render circles(chain.slice(-1))}
              <!-- The levels, counted down the chain in the dots with room for a figure. -->
              {#each chain.slice(1) as { entity, x, y, r } (entity.lei)}
                {#if r >= 6.8}
                  <text
                    {x}
                    y={y + 4}
                    text-anchor="middle"
                    class="mark-label tabular-nums"
                    font-weight="600"
                    fill={labelInk(
                      PLACES[entity.place === "unstated" ? "home" : entity.place].colour,
                    )}>{entity.level}</text
                  >
                {/if}
              {/each}
            </g>
            {#if lit === undefined}
              <!-- Leaders are dotted here, and not Annotation's own, as a plain line is a tie. -->
              {#each names as { id, lines: text, x, y, leader } (id)}
                {#if leader !== undefined}
                  <line {...leader} stroke={ink.primary} stroke-dasharray="1.5 2.5" />
                {/if}
                <Annotation {x} {y} {text} anchor="middle" />
              {/each}
            {:else}
              <!-- Its way up to the head, and everything under it. -->
              <g pointer-events="none">
                {#each lit.branch as l (l.lei)}
                  <line x1={l.x1} y1={l.y1} x2={l.x2} y2={l.y2} stroke={ink.mixed} />
                {/each}
                {#each lit.way as l (l.lei)}
                  <line
                    x1={l.x1}
                    y1={l.y1}
                    x2={l.x2}
                    y2={l.y2}
                    stroke={ink.primary}
                    stroke-width="2.5"
                  />
                {/each}
                {@render circles(lit.dots)}
                <circle
                  cx={lit.dot.x}
                  cy={lit.dot.y}
                  r={lit.dot.r + 2}
                  fill="none"
                  stroke={ink.primary}
                  stroke-width="2"
                />
              </g>
            {/if}
          </g>
        {/key}
      </svg>
    {/if}

    <p class="sr-only" role="status">
      {#if lit !== undefined}
        {lit.dot.entity.name}, {countryOf(lit.dot.entity)}, level {lit.dot.entity.level}
      {/if}
    </p>
    {#if lit !== undefined}
      <Tip x={lit.dot.x} y={tipY(lit.dot)} gap={lit.dot.r + 10} {width} {height}>
        <TipRows title={lit.dot.entity.name} sub={countryOf(lit.dot.entity)} rows={lit.rows} />
      </Tip>
    {/if}
  </div>
</div>
