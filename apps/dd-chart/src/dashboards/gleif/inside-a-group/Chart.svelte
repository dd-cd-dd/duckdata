<script lang="ts">
  // One group as a tree: a dot an entity, those with nothing under them close round the one they
  // hang from, and those with something under them joined to it by a line. layout.ts places the dots,
  // labels.ts the names; the pointer takes the nearest dot, as on a phone a dot is 3 px.
  import { fade } from "svelte/transition";
  import { prefersReducedMotion } from "svelte/motion";
  import { ink, labelInk } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { countryName } from "../data";
  import { dismiss } from "../dismiss";
  import { formatCount } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import type { GroupId } from "./groups";
  import { place, type Wanted } from "./labels";
  import { layout, type Dot, type Point } from "./layout";
  import { branchOf, PLACES, TIES, wayUp, type Entity, type Group } from "./load";
  import Picker from "./Picker.svelte";
  import { inSentence, inWords, reading } from "./words";

  let {
    groups,
    group,
    picked = $bindable(),
  }: { groups: readonly Group[]; group: Group; picked: GroupId } = $props();

  const country = $derived(inSentence(group.head.country));
  const KEY = $derived<readonly KeyItem[]>([
    { ...PLACES.head, gloss: `${group.head.name}: every other entity hangs from it` },
    { ...PLACES.home, gloss: `Formed under the law of ${country}, and not a fund` },
    {
      ...PLACES.abroad,
      gloss: `Formed under the law of any country but ${country}, and not a fund`,
    },
    { ...PLACES.fund, gloss: "A fund, an umbrella fund or a sub-fund, in any country" },
  ]);

  let width = $state(0);
  const wide = $derived(width >= 700);
  const height = $derived(wide ? 560 : 460);
  /** The room for the dots, less that round them for the names at the edge. */
  const room = $derived({ x: width - (wide ? 32 : 16), y: height - (wide ? 52 : 48) });
  /** In steps, so that a window being resized does not lay the group out again at every px. */
  const aspect = $derived(Math.round((10 * room.x) / room.y) / 10);
  const plan = $derived(layout(group.head, Math.max(0.5, aspect)));
  const dots = $derived.by(() => {
    const { left, right, top, bottom } = plan;
    // Px a unit: what fits, but not so much that a small group swells.
    const k = Math.min(room.x / (right - left), room.y / (bottom - top), wide ? 23 : 15);
    const at = (p: Point): Point => ({
      x: width / 2 + (p.x - (left + right) / 2) * k,
      y: height / 2 + (p.y - (top + bottom) / 2) * k,
    });
    return plan.dots.map((d): Dot => ({
      ...d,
      ...at(d),
      from: at(d.from),
      r: d.r * k,
      disc: d.disc * k,
    }));
  });
  const byLei = $derived(new Map(dots.map((d) => [d.entity.lei, d])));
  const dotsOf = (entities: readonly Entity[]): readonly Dot[] =>
    entities.flatMap((e) => byLei.get(e.lei) ?? []);
  const hubs = $derived(dots.filter((d) => d.hub));
  /** The longest way down, where there is more than a step of it. */
  const chain = $derived(group.levels < 3 ? [] : dotsOf(group.chain));

  const names = $derived.by(() => {
    const end = chain.at(-1);
    const wanted = group.names.flatMap(([lei, name]): Wanted[] => {
      const dot = byLei.get(lei);
      if (dot === undefined || dot === end) return [];
      const lines = name.replace("{n}", formatCount(dot.entity.children.length)).split(": ");
      return [{ dot, lines, must: lei === group.head.lei }];
    });
    if (end !== undefined) {
      const { lei, name, country: code } = end.entity;
      const level = `Level ${inWords(group.levels)}:`;
      const short = group.names.find(([known]) => known === lei)?.[1] ?? name;
      const lines = [...(wide ? [`${level} ${short}`] : [level, short]), countryName(code)];
      wanted.splice(1, 0, { dot: end, lines, must: true });
    }
    return place(wanted, { dots, chain, width, height }, wide ? 10 : 6);
  });

  /** The entity under the pointer, or chosen by the keyboard or a tap. */
  let active = $state.raw<Entity>();
  const lit = $derived.by(() => {
    const dot = byLei.get(active?.lei ?? "");
    if (dot === undefined) return undefined;
    const { above, children, under, level, lapsed, lei } = dot.entity;
    const rows: readonly TipRow[] = [
      ...(above === undefined
        ? []
        : [
            { label: `${TIES[above.tie].says} ${above.entity.name}` },
            { label: "Level", value: `${formatCount(level)} of ${formatCount(group.levels)}` },
          ]),
      ...(children.length === 0
        ? []
        : [{ label: "Directly under it", value: formatCount(children.length) }]),
      ...(under === children.length
        ? []
        : [{ label: "Under it at any level", value: formatCount(under) }]),
      { label: lapsed ? "LEI, not renewed" : "LEI", value: lei },
    ];
    return { dot, rows, way: dotsOf(wayUp(dot.entity)), branch: dotsOf(branchOf(dot.entity)) };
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
  const tipY = ({ x, y, from }: Dot): number => {
    // It opens to the right where some 300 px are free there, else to the left.
    if (wide && (x + 300 <= width ? from.x <= x : from.x >= x)) return y;
    return y + ((from.y <= y ? y + 150 <= height : y < 150) ? 84 : -84);
  };
</script>

{#snippet ties(shown: readonly Dot[], stroke: string, thick = 1)}
  {#each shown as { entity, x, y, from } (entity.lei)}
    <line x1={from.x} y1={from.y} x2={x} y2={y} {stroke} stroke-width={thick} />
  {/each}
{/snippet}
{#snippet circles(shown: readonly Dot[])}
  {#each shown as { entity, x, y, r, hub } (entity.lei)}
    <circle
      cx={x}
      cy={y}
      {r}
      fill={PLACES[entity.place].colour}
      stroke={hub ? ink.surface : "none"}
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
    {@attach dismiss(clear)}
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
              {@render ties(hubs, ink.mixed)}
              {@render circles(dots.filter((d) => !d.hub))}
              <!-- Over the leaves it passes, with a rim to part it from them. -->
              {@render ties(chain, ink.surface, wide ? 5 : 4)}
              {@render ties(chain, ink.primary, 2.5)}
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
                    fill={labelInk(PLACES[entity.place].colour)}>{entity.level}</text
                  >
                {/if}
              {/each}
            </g>
            {#if lit === undefined}
              <!-- Leaders are dotted here, and not Annotation's own, as a plain line is a tie. -->
              {#each names as { lines, x, y, leader }, i (i)}
                {#if leader !== undefined}
                  {@const { from, to } = leader}
                  <line
                    x1={from.x}
                    y1={from.y}
                    x2={to.x}
                    y2={to.y}
                    stroke={ink.primary}
                    stroke-dasharray="1.5 2.5"
                  />
                {/if}
                <Annotation {x} {y} text={lines} anchor="middle" />
              {/each}
            {:else}
              <!-- Its way up to the head, and everything under it. -->
              <g pointer-events="none">
                {@render ties(lit.branch, ink.mixed)}
                {@render ties(lit.way, ink.primary, 2.5)}
                {@render circles(lit.way)}
                {@render circles(lit.branch)}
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
        {lit.dot.entity.name}, {countryName(lit.dot.entity.country)}, level {lit.dot.entity.level}
      {/if}
    </p>
    {#if lit !== undefined}
      <Tip x={lit.dot.x} y={tipY(lit.dot)} gap={lit.dot.r + 10} {width} {height}>
        <TipRows
          title={lit.dot.entity.name}
          sub={countryName(lit.dot.entity.country)}
          rows={lit.rows}
        />
      </Tip>
    {/if}
  </div>
</div>
