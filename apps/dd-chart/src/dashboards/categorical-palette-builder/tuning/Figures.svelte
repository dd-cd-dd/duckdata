<script lang="ts">
  import { editor } from "../../palette/palette.svelte";
  import { sampled } from "../solver/candidates";
  import { HUELESS } from "./box";
  import { NAMES, type Distance, type Standing } from "./figures";
  import type { Question } from "./solve";

  // The palette before and after. Each colour meets its other self on a straight edge, and so do the
  // two backgrounds, as that is where a slight change shows; the table has what was changed.
  let {
    before,
    after,
    question,
    ids,
    ontune,
  }: {
    before: Standing;
    after: Standing;
    question: Question;
    /** The swatches' ids, in the order of the colours. */
    ids: readonly number[];
    ontune: (id: number | "page", tuned: boolean) => void;
  } = $props();

  const AXES = ["h", "c", "l"] as const;
  /** Within this of the end of its range, a move counts as held back by it. */
  const AT_END = 0.25;

  const rows = $derived(
    [
      ...before.colours.map((was, i) => ({ id: ids[i] ?? i, name: String(i + 1), was, i })),
      { id: "page" as const, name: "Background", was: { hex: before.page }, i: -1 },
    ].map(({ id, name, was, i }) => {
      const is = after.colours[i]?.hex ?? after.page;
      const [from, to] = [sampled(was.hex), sampled(is)];
      const turn = ((to.h - from.h + 540) % 360) - 180;
      return {
        id,
        name,
        was: was.hex,
        is,
        tuned: i < 0 ? question.page.tuned : (question.colours[i]?.tuned ?? false),
        figures: [before.colours[i], after.colours[i]],
        // A hue means nothing in a near grey.
        moves: {
          h: Math.min(from.c, to.c) < HUELESS ? undefined : turn,
          c: to.c - from.c,
          l: to.l - from.l,
        },
      };
    }),
  );

  const signed = (value: number): string => {
    const text = Math.abs(value).toFixed(1);
    return Number(text) === 0 ? "0" : `${value < 0 ? "−" : "+"}${text}`;
  };
</script>

<figure class="overflow-hidden rounded-sm text-xs" aria-hidden="true">
  {#each [{ name: "Before", side: before }, { name: "After", side: after }] as { name, side }, half (name)}
    <div
      class={[
        "flex gap-2 px-3 sm:gap-4 sm:px-4",
        half === 0 ? "items-end pt-3" : "items-start pb-3",
      ]}
      style:background={side.page}
      style:color={editor.ink}
    >
      <span class={["w-10 shrink-0 sm:w-14", half === 0 ? "pb-1" : "pt-1"]}>{name}</span>
      <div class="grid flex-1 grid-cols-7 gap-1.5 sm:gap-4">
        {#each side.colours as { hex }, i (i)}
          <div class="text-center">
            {#if half === 0}<span class="mb-1 block">{i + 1}</span>{/if}
            <span class="block h-14 sm:h-16" style:background={hex}></span>
          </div>
        {/each}
      </div>
    </div>
  {/each}
</figure>

{#snippet distance({ value, state }: Distance, to?: number)}
  <span class={["block whitespace-nowrap", state === "tight" && "font-semibold"]}>
    {#if to !== undefined}<span class="font-normal">{to + 1}:&nbsp;</span>{/if}{value.toFixed(
      2,
    )}{#if state === "broken"}<span aria-hidden="true">&nbsp;✕</span><span class="sr-only"
        >, breaks the limit</span
      >{/if}
  </span>
{/snippet}

<table class="w-full text-right text-xs tabular-nums sm:text-sm">
  <caption class="sr-only">
    Each colour and the background: whether it may change, then before and after
  </caption>
  <thead>
    <tr class="border-b border-axis align-bottom">
      <th scope="col" class="py-1 text-left font-normal">Tune</th>
      <th scope="col" class="py-1 text-left font-normal">Hex</th>
      {#each AXES as axis (axis)}
        <th scope="col" class="py-1 pl-2 font-normal sm:pl-3">
          <span class="sm:hidden" aria-hidden="true">{axis.toUpperCase()}</span>
          <span class="max-sm:sr-only">{NAMES[axis]}</span>
        </th>
      {/each}
      <th scope="col" class="py-1 pl-2 font-normal">
        ΔE <span class="max-sm:sr-only">to background</span>
      </th>
      <th scope="col" class="py-1 pl-2 font-normal max-sm:hidden">Squared</th>
      <th scope="col" class="py-1 pl-2 font-normal">
        Nearest <span class="max-sm:sr-only">colour</span>
      </th>
    </tr>
  </thead>
  <tbody>
    {#each rows as { id, name, was, is, tuned, moves, figures } (id)}
      <tr class="border-b border-hairline">
        <th scope="row" class="py-1.5 text-left font-normal">
          <label class="flex w-fit cursor-pointer items-center gap-1.5">
            <input
              type="checkbox"
              class="accent-ink"
              checked={tuned}
              aria-label={id === "page" ? "Tune the background" : `Tune colour ${name}`}
              onchange={(event) => {
                ontune(id, event.currentTarget.checked);
              }}
            />
            <span class="block w-4 border border-hairline sm:w-7" aria-hidden="true">
              <span class="block h-4" style:background={was}></span>
              <span class="block h-4" style:background={is}></span>
            </span>
            {#if id === "page"}
              <span class="sm:hidden">Bg</span><span class="max-sm:hidden">Background</span>
            {:else}
              <span class="w-2">{name}</span>
            {/if}
          </label>
        </th>
        <td class="py-1.5 text-left font-mono text-[11px] sm:text-xs">
          <span class="block">{was}</span>
          {#if is === was}<span class="block font-sans">{tuned ? "same" : "fixed"}</span>
          {:else}<strong class="block">{is}</strong>{/if}
        </td>
        {#each AXES as axis (axis)}
          {@const move = moves[axis]}
          {@const range = question.settings[axis]}
          {@const held = tuned && move !== undefined && range - Math.abs(move) < AT_END}
          <td class="py-1.5 pl-2 sm:pl-3">
            <span class={["block", held && "font-semibold"]}>
              {move === undefined ? "–" : signed(move)}{#if held}<span class="sr-only"
                  >, at the end of its range</span
                >{/if}
            </span>
            {#if tuned && move !== undefined && range > 0}
              <!-- The range as a line, where the colour began at its middle and where it is now. -->
              <svg
                class="mt-1 ml-auto block h-2 w-full max-w-8 sm:max-w-16 overflow-visible"
                viewBox="-1 -1 2 2"
                preserveAspectRatio="none"
                aria-hidden="true"
              >
                <path
                  d="M-1 0H1M-1 -0.6V0.6M0 -0.4V0.4M1 -0.6V0.6"
                  class="stroke-axis"
                  vector-effect="non-scaling-stroke"
                />
                <path
                  d="M{move / range} -1V1"
                  class="stroke-ink"
                  stroke-width="3"
                  vector-effect="non-scaling-stroke"
                />
              </svg>
            {/if}
          </td>
        {/each}
        <td class="py-1.5 pl-2">
          {#each figures as figure, i (i)}{#if figure}{@render distance(
                figure.fromPage,
              )}{/if}{/each}
        </td>
        <td class="py-1.5 pl-2 max-sm:hidden">
          {#each figures as figure, i (i)}
            {#if figure}<span class="block">{(figure.fromPage.value ** 2).toFixed(0)}</span>{/if}
          {/each}
        </td>
        <td class="py-1.5 pl-2">
          {#each figures as figure, i (i)}
            {#if figure}{@render distance(figure.nearest, figure.nearest.to)}{/if}
          {/each}
        </td>
      </tr>
    {/each}
  </tbody>
</table>
<p class="text-xs">
  Above, as it is; below, as it would be. Bold is at a limit or at the end of a range{#if before.pairs.some(({ state }) => state === "broken") || before.colours.some(({ fromPage }) => fromPage.state === "broken")},
    ✕ breaks a limit{/if}.
</p>
