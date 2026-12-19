<script lang="ts">
  import chroma from "chroma-js";
  import AxisRange from "../builder/AxisRange.svelte";
  import { LIMIT, type Axis, type Space } from "../../palette/space";
  import { NAMES, type Parameters } from "./model";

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

  const hueStrip = `linear-gradient(to right, ${Array.from({ length: 37 }, (_, i) =>
    chroma.hcl(i * 10, 40, 70).hex(),
  ).join()})`;

  /** What else holds the colour, in words, as those controls are folded away at first. */
  const also = $derived.by((): string => {
    const { space, hueWithin, priority, fromPage, fromInk } = parameters;
    const [from, to] = space.h;
    return [
      priority.kind === "hue first"
        ? `hue first, in steps of ${String(priority.step)}°`
        : `a degree of hue worth ${String(priority.perDegree)} ΔE`,
      ...(hueWithin < 180 ? [`at most ${String(hueWithin)}° from the hue`] : []),
      // A range that ends where it begins holds every hue.
      ...(from === to || (from === 0 && to === LIMIT.h)
        ? []
        : [`hue ${String(from)}–${String(to)}`]),
      `chroma ${space.c.map(String).join("–")}`,
      `lightness ${space.l.map(String).join("–")}`,
      ...(fromPage > 0 ? [`at least ${String(fromPage)} ΔE from the page`] : []),
      ...(fromInk > 0 ? [`at least ${String(fromInk)} ΔE from font & marker`] : []),
    ].join("; ");
  });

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
  {@const digits = step < 1 ? 1 : 0}
  {@const shown = value?.toFixed(digits) ?? ""}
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
            // Rounded first: what is solved for is the number shown.
            const typed = Number(event.currentTarget.valueAsNumber.toFixed(digits));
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
        The colour taken out is a grey and has no hue, so only greys are close to it. Move the
        slider to pick a hue.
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
    name: NAMES.apart,
    unit: "ΔE",
    value: parameters.apart,
    max: 60,
    set: (apart) => {
      onchange({ apart });
    },
  })}

  <p class="text-xs">Also: {also}.</p>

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
          name: "Count the hue in steps of",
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
        name: NAMES.hueWithin,
        unit: "°",
        value: parameters.hueWithin,
        min: 1,
        max: 180,
        set: (hueWithin) => {
          onchange({ hueWithin });
        },
      })}
      {@render amount({
        name: NAMES.fromPage,
        unit: "ΔE",
        value: parameters.fromPage,
        max: 80,
        set: (fromPage) => {
          onchange({ fromPage });
        },
      })}
      {@render amount({
        name: NAMES.fromInk,
        unit: "ΔE",
        value: parameters.fromInk,
        max: 80,
        set: (fromInk) => {
          onchange({ fromInk });
        },
      })}
      {@render amount({
        name: "Candidates at least this far apart",
        unit: "ΔE",
        value: parameters.between,
        min: 2,
        max: 40,
        set: (between) => {
          onchange({ between });
        },
      })}
      <div class="space-y-2">
        <p>Colour space</p>
        {#each ["h", "c", "l"] as const as axis (axis)}
          <AxisRange
            letter={axis.toUpperCase()}
            name={NAMES[axis]}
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
