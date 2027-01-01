<script lang="ts">
  // One panel: a line per state through every May, on a log wage scale, with the nation in bold. The
  // pointer or the arrow keys pick a state and a May, and both panels draw the pick.
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatChange } from "../format";
  import Tip from "../Tip.svelte";
  import { at, formatHourly, MEASURES } from "./load";
  import type { Floor, Measure, Place, Point, Pointed } from "./load";

  let {
    floor,
    measure,
    title,
    pointed = $bindable(),
  }: {
    floor: Floor;
    measure: Measure;
    title: string;
    pointed: Pointed | undefined;
  } = $props();

  const LINE = 14;
  /** Inside the field's sides, so the dot of a picked first or last May is whole on it. */
  const INSET = 5;
  const TICKS = [8, 10, 12, 14, 16, 18, 20, 25, 30, 35, 40, 50];

  let width = $state(0);
  const height = $derived(width < 420 ? 300 : 360);
  const padding = { left: 40, right: 100, top: 10, bottom: 26 } as const;
  const plotW = $derived(Math.max(0, width - padding.left - padding.right));
  const plotH = $derived(height - padding.top - padding.bottom);

  // Both panels span the same ratio from bottom to top, the wider of the two measures' and a little
  // air, so the same vertical gap is the same ratio between two states in either.
  const domain = $derived.by((): [number, number] => {
    const AIR = 1.04;
    const wages = (m: Measure) => floor.states.flatMap((s) => s.points.map((p) => p[m]));
    const ratios = MEASURES.map(([m]) => Math.max(...wages(m)) / Math.min(...wages(m)));
    const low = Math.min(...wages(measure));
    return [low / AIR, low * Math.max(...ratios) * AIR];
  });
  const xs = $derived(
    scaleLinear()
      .domain([floor.from, floor.to])
      .range([INSET, Math.max(INSET, plotW - INSET)]),
  );
  const ys = $derived(scaleLog().domain(domain).range([plotH, 0]));

  const path = (place: Place): string =>
    place.points
      .map((p, i) => `${i === 0 ? "M" : "L"}${xs(p.year).toFixed(1)},${ys(p[measure]).toFixed(1)}`)
      .join("");

  const quiet = $derived(floor.states.filter((s) => s.color === ink.axis));
  const named = $derived([...floor.states.filter((s) => s.color !== ink.axis), floor.nation]);
  const picked = $derived(pointed?.place);
  // Dark grey for a picked state with no colour of its own: black is the nation's.
  const pickedColor = $derived(picked?.color === ink.axis ? ink.mixed : picked?.color);

  // End labels at the last May, nudged apart top-down to a line's height, then pulled back up if the
  // stack runs off the bottom.
  const labels = $derived.by(() => {
    let last = -Infinity;
    const stack = [...named, ...(picked && !named.includes(picked) ? [picked] : [])]
      .flatMap((place) => {
        const p = at(place, floor.to);
        return p ? [{ place, y: ys(p[measure]) }] : [];
      })
      .toSorted((a, b) => a.y - b.y)
      .map((l) => {
        last = Math.max(l.y, last + LINE);
        return { ...l, ly: last };
      });
    const over = Math.max(0, last - plotH - 4);
    return stack.map((l) => ({ ...l, ly: l.ly - over }));
  });

  const marks = (year: number): Pointed[] =>
    floor.states.flatMap((place) => {
      const p = at(place, year);
      return p ? [{ place, point: p, measure }] : [];
    });

  /** The state nearest the pointer in the May under it, within 16px. */
  function point(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const x = Math.min(plotW, Math.max(0, e.clientX - box.left - padding.left));
    const y = e.clientY - box.top - padding.top;
    const gap = (m: Pointed) => Math.abs(ys(m.point[measure]) - y);
    const [nearest] = marks(Math.round(xs.invert(x))).toSorted((a, b) => gap(a) - gap(b));
    pointed = nearest && gap(nearest) <= 16 ? nearest : undefined;
  }

  const STEPS: Readonly<Record<string, readonly [years: number, ranks: number]>> = {
    ArrowLeft: [-1, 0],
    ArrowRight: [1, 0],
    ArrowUp: [0, -1],
    ArrowDown: [0, 1],
  };
  /** Left and right step the May, up and down the wage rank; the first key picks the last May's top. */
  function key(e: KeyboardEvent) {
    const step = STEPS[e.key];
    if (step) {
      const year = pointed ? pointed.point.year + step[0] : floor.to;
      const ranked = marks(Math.min(floor.to, Math.max(floor.from, year))).toSorted(
        (a, b) => b.point[measure] - a.point[measure],
      );
      const rank = ranked.findIndex((m) => m.place === picked) + step[1];
      pointed = ranked[Math.min(ranked.length - 1, Math.max(0, rank))];
    } else if (pointed && e.key === "Escape") pointed = undefined;
    else return;
    e.preventDefault();
  }

  /** "highest", "3rd highest", "2nd lowest": counted from the nearer end, ties sharing a place. */
  function standing(p: Point): string {
    const wages = floor.states.flatMap((s) => at(s, p.year)?.[measure] ?? []);
    const above = wages.filter((w) => w > p[measure]).length;
    const below = wages.filter((w) => w < p[measure]).length;
    const [k, end] = above <= below ? [above + 1, "highest"] : [below + 1, "lowest"];
    const suffix = k > 3 && k < 21 ? "th" : (["th", "st", "nd", "rd"][k % 10] ?? "th");
    return k === 1 ? end : `${String(k)}${suffix} ${end}`;
  }
</script>

<figure class="min-w-0 space-y-1">
  <figcaption class="axis-title">{title}</figcaption>
  <div
    bind:clientWidth={width}
    style:height="{height}px"
    class="relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    tabindex="0"
    role="slider"
    aria-label="{title}: a line per state, {floor.from} to {floor.to}"
    aria-valuemin={floor.from}
    aria-valuemax={floor.to}
    aria-valuenow={pointed?.point.year ?? floor.to}
    aria-valuetext={pointed
      ? `${pointed.place.name}, May ${String(pointed.point.year)}: ${formatHourly(pointed.point[measure])}, ${standing(pointed.point)} of ${String(floor.states.length)} states`
      : "Left and right step through the years, up and down through the states by wage"}
    onkeydown={key}
    onblur={() => {
      // Not when a tap in the other panel, which takes the focus, has just picked there.
      if (pointed?.measure === measure) pointed = undefined;
    }}
  >
    {#if width > 0}
      <svg
        {width}
        {height}
        aria-hidden="true"
        onpointermove={point}
        onpointerdown={point}
        onpointerleave={(e) => {
          if (e.pointerType === "mouse") pointed = undefined;
        }}
        class="block touch-pan-y"
      >
        <g transform="translate({padding.left},{padding.top})">
          <!-- The green and blue are about as light as a dark figure, so the lines are on white. -->
          <rect class="on-white" width={plotW} height={plotH} fill={ink.surface} />
          {#each TICKS.filter((t) => t >= domain[0] && t <= domain[1]) as t (t)}
            <line class="on-white" x2={plotW} y1={ys(t)} y2={ys(t)} stroke={ink.hairline} />
            <text x={-8} y={ys(t)} dy="0.32em" text-anchor="end" class="tick">${t}</text>
          {/each}
          <!-- Counted back from the last May: both steps also land on 2011, the first. -->
          {#each floor.nation.points.filter((p) => (floor.to - p.year) % (plotW < 300 ? 7 : 2) === 0) as { year } (year)}
            <text x={xs(year)} y={plotH + 18} text-anchor="middle" class="tick">{year}</text>
          {/each}
          <g class="on-white">
            <line x2={plotW} y1={plotH} y2={plotH} stroke={ink.axis} />
            {#each quiet as s (s.name)}
              <path d={path(s)} fill="none" stroke={s.color} />
            {/each}
            {#each named as s (s.name)}
              <path
                d={path(s)}
                fill="none"
                stroke={s.color}
                stroke-width={s === floor.nation ? 2.5 : 2}
              />
            {/each}
            {#if pointed}
              {@const x = xs(pointed.point.year)}
              <path d={path(pointed.place)} fill="none" stroke={pickedColor} stroke-width="2.5" />
              <line x1={x} x2={x} y1={0} y2={plotH} stroke={ink.axis} stroke-dasharray="2 2" />
              <circle cx={x} cy={ys(pointed.point[measure])} r="4" fill={pickedColor} />
            {/if}
          </g>
          {#each labels as l (l.place.name)}
            <line x1={plotW + 2} x2={plotW + 8} y1={l.y} y2={l.ly} stroke={ink.axis} />
            <text
              x={plotW + 10}
              y={l.ly}
              dy="0.32em"
              class="mark-label"
              font-weight={l.place === floor.nation || l.place === picked ? 600 : 400}
              fill={ink.primary}>{l.place.name}</text
            >
          {/each}
        </g>
      </svg>
      {#if pointed?.measure === measure}
        {@const { place, point: p } = pointed}
        {@const [first, nation] = [at(place, floor.from), at(floor.nation, p.year)]}
        {@const left = padding.left + xs(p.year)}
        <Tip
          width={240}
          top={Math.min(padding.top + ys(p[measure]) + 14, height - 126)}
          left={left > width / 2 ? left - 252 : left + 12}
        >
          <p class="font-semibold">{place.name}, May {p.year}</p>
          <table class="mt-1 w-full tabular-nums">
            <thead>
              <tr class="text-secondary">
                <th></th>
                <th class="text-right font-normal">State</th>
                <th class="pl-3 text-right font-normal">US</th>
              </tr>
            </thead>
            <tbody>
              {#each MEASURES as [m, label] (m)}
                <tr class={["whitespace-nowrap", m === measure && "font-semibold"]}>
                  <td>{label}</td>
                  <td class="pl-3 text-right">{formatHourly(p[m])}</td>
                  <td class="pl-3 text-right text-secondary"
                    >{nation ? formatHourly(nation[m]) : "–"}</td
                  >
                </tr>
              {/each}
            </tbody>
          </table>
          <p class="mt-1 text-secondary first-letter:uppercase">
            {standing(p)}
            {measure === "p10" ? "floor" : "median"} of {floor.states.length} states
          </p>
          {#if first && first !== p}
            <p class="mt-1 text-secondary">
              Since {floor.from}: floor {formatChange(p.p10 / first.p10)}, median
              {formatChange(p.median / first.median)}
            </p>
          {/if}
        </Tip>
      {/if}
    {/if}
  </div>
</figure>
