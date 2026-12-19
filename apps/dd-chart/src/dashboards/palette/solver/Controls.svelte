<script lang="ts">
  import chroma from "chroma-js";
  import AxisRange from "../builder/AxisRange.svelte";
  import { LIMIT, type Axis, type Space } from "../builder/space";
  import type { Parameters } from "./model";

  // What the solver is asked for: the three parameters that shape the answer most, the rest folded.
  let {
    parameters,
    own,
    onchange,
  }: {
    parameters: Parameters;
    /** The hue asked for is still that of the colour taken out. */
    own: boolean;
    onchange: (change: Partial<Parameters>) => void;
  } = $props();

  const AXES: readonly { readonly axis: Axis; readonly name: string }[] = [
    { axis: "h", name: "Hue" },
    { axis: "c", name: "Chroma" },
    { axis: "l", name: "Lightness" },
  ];
  const hueStrip = `linear-gradient(to right, ${Array.from({ length: 37 }, (_, i) =>
    chroma.hcl(i * 10, 40, 70).hex(),
  ).join()})`;

  /** What a slider needs to know; the number beside it takes the same range. */
  interface Amount {
    readonly name: string;
    readonly unit: "°" | "ΔE";
    /** Undefined while there is none, as for the hue of a grey. */
    readonly value: number | undefined;
    readonly min?: number;
    readonly max: number;
    readonly step?: number;
    readonly strip?: string;
    readonly set: (value: number) => void;
  }
</script>

{#snippet amount({ name, unit, value, min = 0, max, step = 1, strip, set }: Amount)}
  {@const shown = value?.toFixed(step < 1 ? 1 : 0) ?? ""}
  <div class="space-y-1">
    <div class="flex items-center justify-between gap-3">
      <span>{name}</span>
      <span class="flex shrink-0 items-center gap-1">
        <input
          type="number"
          class="w-14 border border-(--rule) bg-transparent px-1 py-0.5 text-right tabular-nums"
          aria-label="{name}, {unit}"
          {min}
          {max}
          {step}
          value={shown}
          onchange={(event) => {
            const typed = event.currentTarget.valueAsNumber;
            if (!Number.isNaN(typed)) set(Math.min(max, Math.max(min, typed)));
            // Cleared, or cut back to what it already was: neither redraws anything.
            event.currentTarget.value = shown;
          }}
        />
        <span class="w-5">{unit}</span>
      </span>
    </div>
    {#if strip !== undefined}<div class="mx-2 h-2" style:background={strip}></div>{/if}
    <input
      type="range"
      class="block w-full cursor-pointer accent-(--ink)"
      aria-label={name}
      aria-valuetext={shown === "" ? "none" : `${shown} ${unit}`}
      {min}
      {max}
      {step}
      value={value ?? min}
      oninput={(event) => {
        set(event.currentTarget.valueAsNumber);
      }}
    />
  </div>
{/snippet}

<div class="space-y-4">
  <div>
    {@render amount({
      name: "Closest to hue",
      unit: "°",
      value: parameters.hue === "none" ? undefined : parameters.hue,
      max: 360,
      strip: hueStrip,
      set: (hue) => {
        onchange({ hue });
      },
    })}
    <p class="text-xs">
      {#if parameters.hue === "none"}
        The colour taken out is a grey, so no hue is closer than another. Move the slider to pick
        one.
      {:else if own}
        The hue of the colour taken out.
      {:else}
        Your own choice.
      {/if}
    </p>
  </div>

  <fieldset>
    <legend>Average distance to the other six</legend>
    <div class="mt-1 flex flex-wrap gap-x-4 gap-y-1">
      {#each [{ value: "least", name: "As small as possible" }, { value: "greatest", name: "As large as possible" }] as const as { value, name } (value)}
        <label class="flex cursor-pointer items-center gap-1.5">
          <input
            type="radio"
            class="accent-(--ink)"
            name="solver-average"
            {value}
            checked={parameters.average === value}
            onchange={() => {
              onchange({ average: value });
            }}
          />
          {name}
        </label>
      {/each}
    </div>
  </fieldset>

  {@render amount({
    name: "At least this far from all six",
    unit: "ΔE",
    value: parameters.apart,
    max: 60,
    set: (apart) => {
      onchange({ apart });
    },
  })}

  <details class="border-t border-(--rule) pt-3">
    <summary class="w-fit cursor-pointer">More restrictions</summary>
    <div class="mt-3 space-y-4">
      <fieldset class="space-y-1">
        <legend>Hue against average distance</legend>
        {#each [{ kind: "hue first", name: "Hue decides, distance breaks ties" }, { kind: "weighed", name: "Weigh one against the other" }] as const as { kind, name } (kind)}
          <label class="flex w-fit cursor-pointer items-center gap-1.5">
            <input
              type="radio"
              class="accent-(--ink)"
              name="solver-priority"
              value={kind}
              checked={parameters.priority.kind === kind}
              onchange={() => {
                onchange({
                  priority: kind === "weighed" ? { kind, perDegree: 0.5 } : { kind, step: 5 },
                });
              }}
            />
            {name}
          </label>
        {/each}
      </fieldset>
      {#if parameters.priority.kind === "hue first"}
        {@render amount({
          name: "Hues this close are a tie",
          unit: "°",
          value: parameters.priority.step,
          min: 1,
          max: 60,
          set: (step) => {
            onchange({ priority: { kind: "hue first", step } });
          },
        })}
      {:else}
        {@render amount({
          name: "One degree of hue is worth",
          unit: "ΔE",
          value: parameters.priority.perDegree,
          max: 3,
          step: 0.1,
          set: (perDegree) => {
            onchange({ priority: { kind: "weighed", perDegree } });
          },
        })}
      {/if}
      {@render amount({
        name: "At most this far from the hue",
        unit: "°",
        value: parameters.hueWithin,
        min: 1,
        max: 180,
        set: (hueWithin) => {
          onchange({ hueWithin });
        },
      })}
      {@render amount({
        name: "At least this far from the page",
        unit: "ΔE",
        value: parameters.fromPage,
        max: 80,
        set: (fromPage) => {
          onchange({ fromPage });
        },
      })}
      {@render amount({
        name: "At least this far from font & marker",
        unit: "ΔE",
        value: parameters.fromInk,
        max: 80,
        set: (fromInk) => {
          onchange({ fromInk });
        },
      })}
      <div class="space-y-2">
        <p>Colour space</p>
        {#each AXES as { axis, name } (axis)}
          <AxisRange
            letter={axis.toUpperCase()}
            {name}
            limit={LIMIT[axis]}
            wraps={axis === "h"}
            range={parameters.space[axis]}
            mapped={false}
            colourAt={(value: number) => {
              const hue = parameters.hue === "none" ? 0 : parameters.hue;
              return chroma
                .hcl(
                  axis === "h" ? value : hue,
                  axis === "c" ? value : axis === "h" ? 40 : 0,
                  axis === "l" ? value : 70,
                )
                .hex();
            }}
            onchange={(range: Space[Axis]) => {
              onchange({ space: { ...parameters.space, [axis]: range } });
            }}
            onprobe={() => undefined}
          />
        {/each}
        <p class="text-xs">
          Starts as the builder's space, but with enough chroma to keep greys out. Changes here stay
          in this window.
        </p>
      </div>
    </div>
  </details>
</div>
