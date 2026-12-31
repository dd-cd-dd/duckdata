<script lang="ts">
  // The section's radio buttons, each with its group drawn small, all to one scale, so the six
  // shapes are seen side by side before one is opened. Native inputs, as in RadioGroup: one tab
  // stop, and the arrow keys move and select.
  import { ink } from "../../../palette";
  import { formatCount } from "../format";
  import { layout, RADIUS } from "./layout";
  import { PLACES, type Group } from "./load";
  import type { GroupId } from "./groups";

  let { groups, value = $bindable() }: { groups: readonly Group[]; value: GroupId } = $props();

  const name = $props.id();
  const ASPECT = 1.7;
  /**
   * The radius of a dot, a little larger than in the chart, or it is lost at this size. All but the
   * head have the same: a large dot with a small one beyond it would look like the head of an arrow.
   */
  const DOT = 1.15 * RADIUS.leaf;

  const drawn = $derived(
    groups.map((group) => {
      const plan = layout(group.head, ASPECT);
      const circle = (x: number, y: number, r: number): string =>
        `M${(x - r).toFixed(2)},${y.toFixed(2)}a${r.toFixed(2)},${r.toFixed(2)} 0 1 0 ${(2 * r).toFixed(2)},0a${r.toFixed(2)},${r.toFixed(2)} 0 1 0 ${(-2 * r).toFixed(2)},0z`;
      return {
        group,
        plan,
        lines: plan.dots
          .filter((d) => d.entity.children.length > 0)
          .map(
            ({ x, y, entity }) =>
              [{ x, y }, plan.dots.find((d) => d.entity === entity.above?.entity)] as const,
          )
          .map(([a, b]) =>
            b === undefined
              ? ""
              : `M${a.x.toFixed(2)},${a.y.toFixed(2)}L${b.x.toFixed(2)},${b.y.toFixed(2)}`,
          )
          .join(""),
        // A path a colour, the head's last, so that nothing covers it.
        fills: (["fund", "unstated", "abroad", "home", "head"] as const).map((place) => ({
          place,
          d: plan.dots
            .filter((d) => d.entity.place === place)
            .map((d) => circle(d.x, d.y, place === "head" ? d.r : DOT))
            .join(""),
        })),
      };
    }),
  );
  /** The width of every little drawing in the layout's units: what the largest group needs. */
  const span = $derived(
    Math.max(
      ...drawn.map(({ plan }) =>
        Math.max(plan.right - plan.left, (plan.bottom - plan.top) * ASPECT),
      ),
    ) + 1,
  );
</script>

<fieldset class="picker grid gap-2">
  <legend class="sr-only">Group</legend>
  {#each drawn as { group, plan, lines, fills } (group.id)}
    <label class="font-chart flex cursor-pointer flex-col gap-1 rounded border text-xs">
      <svg
        viewBox="{(plan.left + plan.right - span) / 2} {(plan.top + plan.bottom - span / ASPECT) /
          2} {span} {span / ASPECT}"
        class="w-full"
        style:aspect-ratio={ASPECT}
        aria-hidden="true"
      >
        <path
          d={lines}
          fill="none"
          stroke={ink.mixed}
          stroke-width="0.75"
          vector-effect="non-scaling-stroke"
        />
        {#each fills as { place, d } (place)}
          <path {d} fill={PLACES[place].colour} />
        {/each}
      </svg>
      <span class="flex items-start gap-1.5">
        <input
          type="radio"
          class="mt-px size-3.5 shrink-0 cursor-pointer appearance-none rounded-full border-[1.5px] border-ink bg-transparent checked:bg-ink checked:shadow-[inset_0_0_0_2.5px_var(--surface)] focus-visible:outline-none"
          {name}
          value={group.id}
          bind:group={value}
        />
        <span class="font-semibold">{group.label}</span>
      </span>
      <span class="text-secondary tabular-nums">
        {formatCount(group.entities.length)} on {group.levels} levels
      </span>
    </label>
  {/each}
</fieldset>

<style>
  @layer components {
    /* Six in a row, or, on a narrower page, two rows of three. */
    .picker {
      grid-template-columns: repeat(6, minmax(0, 1fr));
    }
    @media (max-width: 900px) {
      .picker {
        grid-template-columns: repeat(3, minmax(0, 1fr));
      }
    }
    .picker > label {
      padding: 0.375rem;
      border-color: var(--ink-hairline);
    }
    .picker > label:hover {
      border-color: var(--ink-mixed);
    }
    .picker > label:has(:checked) {
      border-color: var(--ink);
      background: var(--ink-wash);
    }
    .picker > label:has(:focus-visible) {
      outline: 2px solid var(--ink);
      outline-offset: 2px;
    }
  }
</style>
