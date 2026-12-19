<script lang="ts">
  import { averageDistance, averageFrom, deltaE, type Hex } from "../colour";
  import { hueBetween, hueOf, sampled } from "./candidates";
  import { MOST, type Alternative, type Kind } from "./explore";
  import {
    cost,
    NAMES,
    type Candidate,
    type Change,
    type Parameters,
    type Problem,
    type WayOut,
  } from "./model";
  import type { Filled } from "./solver";

  // The colours found, to pick one from, and the one picked beside the one it replaces. Or why there
  // is none and what would let one in.
  let {
    removed,
    problem,
    starting,
    filled,
    waiting,
    offered,
    found,
    shown,
    onchoose,
    onpoint,
    onloosen,
    onretry,
  }: {
    removed: Hex;
    problem: Problem;
    /** The parameters before any was changed. */
    starting: Parameters;
    /** The last answer for this slot; while waiting, to the parameters as they were. */
    filled: Filled | undefined;
    /** What is being waited for. */
    waiting: string | undefined;
    /** The alternatives to the best colour; while looking for them, those of the answer before. */
    offered: readonly Alternative[];
    /** The candidate picked, and the one to show: that under the pointer, if any. */
    found: Hex | undefined;
    shown: Hex | undefined;
    onchoose: (hex: Hex) => void;
    onpoint: (hex: Hex | undefined) => void;
    onloosen: (way: WayOut) => void;
    onretry: () => void;
  } = $props();

  const range = ([from, to]: readonly [number, number]) => `${String(from)}–${String(to)}`;
  const described = (change: Change): string => {
    const name = NAMES[change.restriction];
    if (change.restriction === "h" || change.restriction === "c" || change.restriction === "l")
      return `${name}: ${range(change.from)} to ${range(change.to)}`;
    const unit = change.restriction === "hueWithin" ? "°" : " ΔE";
    return `${name}: ${String(change.from)} to ${String(change.to)}${unit}`;
  };

  /** The ways out, those first that only give back some of what was asked for in here. */
  const waysOut = $derived.by((): readonly WayOut[] => {
    if (filled?.kind !== "none") return [];
    const { parameters } = problem;
    const asked = ({ changes }: WayOut): boolean =>
      changes.every(({ restriction: r }) =>
        r === "h" || r === "c" || r === "l"
          ? parameters.space[r].join() !== starting.space[r].join()
          : parameters[r] !== starting[r],
      );
    return filled.waysOut.toSorted((a, b) => Number(asked(b)) - Number(asked(a)));
  });

  /** Takes the focus from a button that goes away when it is pressed. */
  let status = $state<HTMLElement>();

  const best = $derived(filled?.kind === "found" ? filled.colour : undefined);
  const alternatives = $derived(filled?.kind === "found" ? filled.alternatives : undefined);
  /** Those offered answer the parameters as they are now. */
  const settled = $derived(waiting === undefined && alternatives !== "looking");
  const GROUPS: readonly { readonly kind: Kind; readonly name: string }[] = [
    { kind: "near", name: "Near the best in hue" },
    { kind: "others", name: "Other hues" },
  ];

  const signed = (value: number, digits: number): string => {
    const text = Math.abs(value).toFixed(digits);
    return Number(text) === 0 ? text : `${value < 0 ? "−" : "+"}${text}`;
  };
  /** What a candidate gives up against the best: closeness in hue and average distance. */
  const against = (x: Candidate, to: Candidate) => ({
    hue:
      problem.parameters.hue === "none"
        ? ""
        : hueOf(x) === "none"
          ? "grey"
          : `${signed(x.hueAway - to.hueAway, 0)}°`,
    average: signed(x.averageDistance - to.averageDistance, 1),
  });
  /** The same in words, for the one shown. */
  const compared = $derived.by((): string | undefined => {
    const x = offered.find(({ hex }) => hex === shown);
    if (x === undefined || best === undefined) return undefined;
    const { parameters } = problem;
    const than = (value: number, unit: "°" | " ΔE", words: readonly [string, string, string]) => {
      const text = Math.abs(value).toFixed(unit === "°" ? 0 : 1);
      const [more, less, same] = words;
      return Number(text) === 0 ? same : `${text}${unit} ${value > 0 ? more : less}`;
    };
    const parts = [
      ...(parameters.hue === "none"
        ? []
        : hueOf(x) === "none"
          ? ["a grey"]
          : [
              than(x.hueAway - best.hueAway, "°", [
                "further from the hue",
                "closer to the hue",
                "as close to the hue",
              ]),
            ]),
      `average ${than(x.averageDistance - best.averageDistance, " ΔE", ["larger", "smaller", "the same"])}`,
      // Only here are the two one number.
      ...(parameters.priority.kind === "weighed" && parameters.priority.perDegree > 0
        ? [
            `${(cost(parameters, x.averageDistance, x.hueAway) - best.cost).toFixed(1)} worse in all`,
          ]
        : []),
    ];
    return `Against the best: ${parts.join(", ")}.`;
  });

  /** The figures of both colours, worked out the same way and apart from the solver's own. */
  const rows = $derived.by(() => {
    const { others, page, ink, parameters } = problem;
    const figures = (hex: Hex): readonly { readonly name: string; readonly value: string }[] => {
      const colour = sampled(hex);
      const hue = hueOf(colour);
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
        { name: "Average ΔE to the other six", value: averageFrom(hex, others).toFixed(1) },
        {
          name: "ΔE to the nearest of them",
          value: Math.min(...others.map((other) => deltaE(hex, other))).toFixed(1),
        },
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
    const next = shown === undefined ? undefined : figures(shown);
    return figures(removed).map(({ name, value }, i) => ({
      name,
      before: value,
      after: next?.[i]?.value ?? "–",
    }));
  });
</script>

{#snippet card(colour: Candidate, to: Candidate)}
  {@const { hue, average } = against(colour, to)}
  <label
    class="relative block cursor-pointer text-center text-xs tabular-nums has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-(--ink)"
    onpointerenter={({ pointerType }) => {
      if (pointerType === "mouse" && settled) onpoint(colour.hex);
    }}
  >
    <input
      type="radio"
      class="absolute inset-0 cursor-[inherit] opacity-0"
      name="solver-candidate"
      value={colour.hex}
      checked={colour.hex === found}
      disabled={!settled}
      aria-label={colour === to
        ? `The best, ${colour.hex}`
        : `${colour.hex}, hue ${hue === "" ? "none" : hue}, average ${average} ΔE`}
      onchange={() => {
        onchoose(colour.hex);
      }}
    />
    <span
      class={["block h-10", colour.hex === found && "outline-2 outline-offset-1 outline-(--ink)"]}
      style:background={colour.hex}
    ></span>
    {#if colour === to}
      <strong class="mt-1 block">Best</strong><span class="block">&nbsp;</span>
    {:else}
      <span class="mt-1 block">{hue === "" ? "–" : hue}</span><span class="block">{average} ΔE</span
      >
    {/if}
  </label>
{/snippet}

<div class="space-y-3">
  <div bind:this={status} class="min-h-10 outline-none" role="status" tabindex="-1">
    {#if waiting !== undefined}
      {waiting}
    {:else if alternatives === "looking"}
      Looking for other candidates…
    {:else if filled?.kind === "found"}
      {#if compared !== undefined}
        {compared}
      {:else if best?.hex === removed}
        The best colour is the one taken out.
      {:else if filled.best}
        The best colour for these settings.
      {:else}
        Time ran out. This colour fits, but a better one may exist.
      {/if}
    {:else if filled?.kind === "none"}
      No colour fits all the restrictions.{waysOut.length > 0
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
      {#each waysOut.slice(0, 3) as way (way)}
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

  {#if best !== undefined}
    <fieldset
      class={["space-y-2", !settled && "opacity-50"]}
      onpointerleave={() => {
        onpoint(undefined);
      }}
    >
      <legend class="sr-only">Candidates</legend>
      {#each GROUPS as { kind, name } (kind)}
        {@const colours = offered.filter((x) => x.kind === kind)}
        <div role="group" aria-label={name}>
          <p class="mb-1">{name}</p>
          <div class="grid grid-cols-4 gap-2">
            {#if kind === "near"}{@render card(best, best)}{/if}
            {#each colours as colour (colour.hex)}{@render card(colour, best)}{/each}
            {#each { length: MOST[kind] - colours.length }, i (i)}
              <div class="text-center text-xs">
                <div
                  class="flex h-10 items-center justify-center border border-dashed border-(--rule)"
                >
                  {#if settled && i === 0}{alternatives === "failed" ? "Failed" : "No more"}{/if}
                </div>
                <span class="block">&nbsp;</span><span class="block">&nbsp;</span>
              </div>
            {/each}
          </div>
        </div>
      {/each}
      <p class="text-xs">
        Each fits the settings and is at least {problem.parameters.between} ΔE from the rest. Under it,
        against the best: hue, then average ΔE.
      </p>
    </fieldset>
  {/if}

  <table class="w-full tabular-nums">
    <thead>
      <tr class="border-b border-(--rule) text-left align-bottom">
        <td></td>
        {#each [{ name: "Taken out", hex: removed }, { name: shown === best?.hex ? "Best" : "Candidate", hex: shown }] as { name, hex }, i (i)}
          <th scope="col" class="w-20 py-1 pl-2 text-right font-normal">
            <span
              class={[
                "mb-1 block h-8",
                hex === undefined && "border border-dashed border-(--rule)",
              ]}
              style:background={hex}
            ></span>
            {name}
            <code class="block text-xs">{hex ?? "–"}</code>
          </th>
        {/each}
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
