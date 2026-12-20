<script lang="ts">
  import chroma from "chroma-js";
  import { byAverageDistance, type Hex } from "../../palette/colour";
  import Frame from "../../palette/Frame.svelte";
  import { editor } from "../../palette/palette.svelte";
  import type { Slot } from "../solver/model";
  import Solver from "../solver/Panel.svelte";
  import { weakest } from "../solver/weakest";
  import AxisRange from "./AxisRange.svelte";
  import ColourField from "./ColourField.svelte";
  import Export from "./Export.svelte";
  import {
    generate,
    holdsSeven,
    LIMIT,
    PRESETS,
    START,
    type Axis,
    type Search,
    type Space,
  } from "../../palette/space";
  import SpaceMap from "./SpaceMap.svelte";
  import Swatches from "./Swatches.svelte";

  let space = $state.raw<Space>(START);
  let presetName = $state(PRESETS[0]?.presets[0]?.name ?? "");
  let colorblind = $state(false);
  let clustering = $state<NonNullable<Search["clustering"]>>("k-means");
  let making = $state(false);
  let focused = $state<Hex>();
  /** What the solver is open for. */
  let solving = $state<Slot>();
  /** The value of one axis under the pointer: the other two strips then show the space at it. */
  let probe = $state.raw<{ readonly axis: Axis; readonly value: number }>();

  const AXES: readonly { readonly axis: Axis; readonly name: string }[] = [
    { axis: "h", name: "Hue" },
    { axis: "c", name: "Chroma (from grey to colourful)" },
    { axis: "l", name: "Lightness" },
  ];
  /** What each strip holds the other two axes at while nothing is pointed at. */
  const REST: Readonly<Record<Axis, Readonly<Record<Axis, number>>>> = {
    h: { h: 0, c: 40, l: 70 },
    c: { h: 340, c: 0, l: 70 },
    l: { h: 0, c: 0, l: 0 },
  };

  const possible = $derived(holdsSeven(space));
  const free = $derived(editor.free.length);

  function colourAt(axis: Axis, value: number, height: number): string | undefined {
    const at = { ...REST[axis], [axis]: value };
    if (probe === undefined || probe.axis === axis) return chroma.hcl(at.h, at.c, at.l).hex();
    const probed = probe;
    at[probed.axis] = probed.value;
    for (const { axis: other } of AXES)
      if (other !== axis && other !== probed.axis) {
        const [lo, hi] = space[other];
        at[other] = (lo + (hi > lo ? hi - lo : hi - lo + LIMIT[other]) * height) % 360;
      }
    const colour = chroma.hcl(at.h, at.c, at.l);
    return colour.clipped() ? undefined : colour.hex();
  }

  async function make(): Promise<void> {
    making = true;
    // Two frames, so the button says so before a colour-blind search holds the page for a second.
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
    try {
      const { swatches } = editor;
      const kept = swatches.filter((s) => s.locked);
      const colours = generate(
        space,
        kept.map((s) => s.hex),
        { clustering, colorblind },
      );
      const rest = swatches.filter((s) => !s.locked);
      editor.swatches = byAverageDistance(
        [...kept, ...rest].map((s, i) => ({ ...s, hex: colours[i] ?? s.hex })),
      );
    } finally {
      making = false;
    }
  }
</script>

<Frame
  title="Palette"
  deck="Seven colours to tell categories apart, duckdata's own to begin with. Set the colour space, make a palette as distinct as it allows with iwanthue, replace the colours that do not work, then drag the swatches into the order the charts should use them in: a chart of five categories takes the first five."
>
  <div
    class="grid grid-cols-1 gap-x-8 gap-y-6 text-sm md:grid-cols-2 lg:grid-cols-[1.2fr_1fr_0.8fr]"
  >
    <div class="space-y-3">
      <h3 class="font-semibold">Colour space</h3>
      <select
        class="w-full border border-axis bg-surface px-1 py-1"
        aria-label="Preset"
        bind:value={presetName}
        onchange={() => {
          const chosen = PRESETS.flatMap((g) => g.presets).find((p) => p.name === presetName);
          if (chosen) ({ space, colorblind } = chosen);
        }}
      >
        {#if presetName === ""}<option value="">Presets…</option>{/if}
        {#each PRESETS as { label, presets } (label)}
          <optgroup {label}>
            {#each presets as { name } (name)}<option value={name}>{name}</option>{/each}
          </optgroup>
        {/each}
      </select>
      {#each AXES as { axis, name } (axis)}
        <AxisRange
          letter={axis.toUpperCase()}
          {name}
          limit={LIMIT[axis]}
          wraps={axis === "h"}
          range={space[axis]}
          mapped={probe !== undefined && probe.axis !== axis}
          colourAt={(value: number, height: number) => colourAt(axis, value, height)}
          onchange={(range: Space[Axis]) => {
            space = { ...space, [axis]: range };
            presetName = "";
          }}
          onprobe={(value: number | undefined) =>
            (probe = value === undefined ? undefined : { axis, value })}
        />
      {/each}
      <label class="flex w-fit cursor-pointer items-center gap-1.5">
        <input type="checkbox" class="accent-ink" bind:checked={colorblind} />
        Improve for the colourblind (slow)
      </label>
    </div>

    <SpaceMap {space} {focused} />

    <div class="space-y-3">
      <h3 class="font-semibold">Seven colours</h3>
      <select
        class="w-full border border-axis bg-surface px-1 py-1"
        aria-label="Algorithm"
        bind:value={clustering}
      >
        <option value="k-means">soft (k-means)</option>
        <option value="force-vector">hard (force vector)</option>
      </select>
      <button
        type="button"
        class="w-full cursor-pointer bg-ink px-3 py-1.5 font-semibold text-surface disabled:cursor-default disabled:opacity-40"
        disabled={!possible || making || free === 0}
        onclick={make}>{making ? "Making…" : "Make a palette"}</button
      >
      <p class="text-xs" role="status">
        {#if !possible}
          This space holds too few colours for seven. Widen it.
        {:else if free === 0}
          All seven are locked. Unlock one to change it.
        {:else if free < 7}
          Keeps the {7 - free} locked and makes {free} around {free === 6 ? "it" : "them"}.
        {:else}
          Each press makes a new one. Lock a swatch to keep it.
        {/if}
      </p>
      <button
        type="button"
        class="w-full cursor-pointer border border-ink px-3 py-1.5 font-semibold"
        aria-haspopup="dialog"
        onclick={() => {
          const { swatches, page, ink } = editor;
          const among = free === 0 ? swatches : editor.free;
          solving = weakest(among, swatches, page, ink)?.swatch.id;
        }}>Fill a missing colour…</button
      >
      <div class="space-y-2 border-t border-hairline pt-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          Font &amp; marker
          <ColourField
            label="Font and marker"
            value={editor.ink}
            onchange={(hex: Hex) => (editor.ink = hex)}
          />
        </div>
        <div class="flex flex-wrap items-center justify-between gap-2">
          Figure background
          <ColourField
            label="Figure background"
            value={editor.page}
            onchange={(hex: Hex) => (editor.page = hex)}
          />
        </div>
        <button
          type="button"
          class="w-full cursor-pointer border border-ink px-3 py-1.5 font-semibold"
          aria-haspopup="dialog"
          onclick={() => (solving = "background")}>Optimise the background…</button
        >
      </div>
    </div>
  </div>
  <Swatches
    onfocuscolour={(hex: Hex | undefined) => (focused = hex)}
    onreplace={(id: number) => (solving = id)}
  />
  <Export />
</Frame>

{#if solving !== undefined}
  <Solver {space} slot={solving} onclose={() => (solving = undefined)} />
{/if}
