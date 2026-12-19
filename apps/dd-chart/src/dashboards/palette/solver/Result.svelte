<script lang="ts">
  import { averageDistance, deltaE, type Hex } from "../colour";
  import { hueBetween, hueOf, sampled } from "./candidates";
  import type { Change, Problem, Restriction, WayOut } from "./model";
  import type { Filled } from "./solver";

  // The colour found beside the one it replaces, or why there is none and what would let one in.
  let {
    removed,
    problem,
    filled,
    waiting,
    onloosen,
    onretry,
  }: {
    removed: Hex;
    problem: Problem;
    /** The last answer for this slot; while waiting, to the parameters as they were. */
    filled: Filled | undefined;
    /** What is being waited for. */
    waiting: string | undefined;
    onloosen: (way: WayOut) => void;
    onretry: () => void;
  } = $props();

  const NAMES: Readonly<Record<Restriction, string>> = {
    h: "Hue range",
    c: "Chroma",
    l: "Lightness",
    hueWithin: "At most this far from the hue",
    apart: "At least this far from all six",
    fromPage: "At least this far from the page",
    fromInk: "At least this far from font & marker",
  };
  const range = ([from, to]: readonly [number, number]) =>
    `${String(Math.round(from))}–${String(Math.round(to))}`;
  const described = (change: Change): string => {
    const name = NAMES[change.restriction];
    if (change.restriction === "h" || change.restriction === "c" || change.restriction === "l")
      return `${name}: ${range(change.from)} to ${range(change.to)}`;
    const unit = change.restriction === "hueWithin" ? "°" : " ΔE";
    return `${name}: ${String(change.from)} to ${String(change.to)}${unit}`;
  };

  /** Takes the focus from a button that goes away when it is pressed. */
  let status = $state<HTMLElement>();
  const found = $derived(filled?.kind === "found" ? filled.colour.hex : undefined);

  /** The figures of both colours, worked out the same way and apart from the solver's own. */
  const rows = $derived.by(() => {
    const { others, page, ink, parameters } = problem;
    const figures = (hex: Hex): readonly { readonly name: string; readonly value: string }[] => {
      const colour = sampled(hex);
      const hue = hueOf(colour);
      const distances = others.map((other) => deltaE(hex, other));
      return [
        {
          name: "Degrees from the hue",
          value:
            hue === "none" || parameters.hue === "none"
              ? hue === "none"
                ? "grey"
                : "–"
              : hueBetween(hue, parameters.hue).toFixed(0),
        },
        {
          name: "Average ΔE to the other six",
          value: (distances.reduce((sum, d) => sum + d, 0) / distances.length).toFixed(1),
        },
        { name: "ΔE to the nearest of them", value: Math.min(...distances).toFixed(1) },
        { name: "Average ΔE of all seven", value: averageDistance([...others, hex]).toFixed(1) },
        { name: "ΔE to the page", value: deltaE(hex, page).toFixed(1) },
        { name: "ΔE to font & marker", value: deltaE(hex, ink).toFixed(1) },
        {
          name: "H C L",
          value: [
            hue === "none" ? "–" : colour.h.toFixed(0),
            colour.c.toFixed(0),
            colour.l.toFixed(0),
          ].join(" "),
        },
      ];
    };
    const next = found === undefined ? undefined : figures(found);
    return figures(removed).map(({ name, value }, i) => ({
      name,
      before: value,
      after: next?.[i]?.value ?? "–",
    }));
  });
</script>

<div class="space-y-3">
  <div class="grid grid-cols-2 gap-3">
    <figure>
      <div class="h-20" style:background={removed}></div>
      <figcaption class="mt-1">Taken out <code class="text-xs">{removed}</code></figcaption>
    </figure>
    <figure>
      <div
        class={["h-20", found === undefined && "border border-dashed border-(--ink)"]}
        style:background={found}
      ></div>
      <figcaption class="mt-1">
        {#if found === undefined}Nothing found{filled === undefined ? " yet" : ""}{:else}
          Found <code class="text-xs">{found}</code>
        {/if}
      </figcaption>
    </figure>
  </div>

  <div bind:this={status} class="min-h-5 outline-none" role="status" tabindex="-1">
    {#if waiting !== undefined}
      {waiting}
    {:else if filled?.kind === "found"}
      {#if found === removed}
        The best colour is the one taken out.
      {:else if filled.best}
        The best colour for these settings.
      {:else}
        Time ran out. This colour fits, but a better one may exist.
      {/if}
    {:else if filled?.kind === "none"}
      No colour fits all the restrictions.{filled.waysOut.length > 0
        ? " Any one of these lets one in:"
        : " Loosen one of them."}
    {:else if filled?.kind === "unfinished"}
      The solver stopped without an answer ({filled.status}).
    {:else if filled?.kind === "failed"}
      {filled.message}
    {/if}
  </div>

  {#if filled?.kind === "none"}
    <ul class="space-y-2">
      {#each filled.waysOut.slice(0, 3) as way (way)}
        <li class="flex items-center gap-2">
          <span class="h-8 w-8 shrink-0" style:background={way.colour.hex}></span>
          <span class="min-w-0 flex-1">
            {#each way.changes as change (change.restriction)}
              <span class="block">{described(change)}</span>
            {/each}
          </span>
          <button
            type="button"
            class="cursor-pointer underline underline-offset-2"
            aria-label="Loosen {way.changes.map(described).join(', ')}"
            onclick={() => {
              onloosen(way);
              status?.focus();
            }}>Loosen</button
          >
        </li>
      {/each}
    </ul>
  {:else if waiting === undefined && (filled?.kind === "failed" || filled?.kind === "unfinished")}
    <button
      type="button"
      class="cursor-pointer border border-(--ink) px-3 py-1 font-semibold"
      onclick={() => {
        onretry();
        status?.focus();
      }}>Try again</button
    >
  {/if}

  <table class="w-full tabular-nums">
    <thead>
      <tr class="border-b border-(--rule) text-left">
        <td></td>
        <th scope="col" class="py-1 pl-2 text-right font-normal">Taken out</th>
        <th scope="col" class="py-1 pl-2 text-right font-normal">Found</th>
      </tr>
    </thead>
    <tbody>
      {#each rows as { name, before, after } (name)}
        <tr class="border-b border-(--rule)">
          <th scope="row" class="py-1 text-left font-normal">{name}</th>
          <td class="py-1 pl-2 text-right whitespace-nowrap">{before}</td>
          <td class="py-1 pl-2 text-right font-semibold whitespace-nowrap">{after}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
