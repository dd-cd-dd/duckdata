<script lang="ts">
  import chroma from "chroma-js";
  import { tick } from "svelte";
  import { labelInk } from "../../../palette";
  import { averageDistance, byAverageDistance, type Hex } from "../../palette/colour";
  import { editor, type Swatch } from "../../palette/palette.svelte";
  import ColourField from "./ColourField.svelte";

  // The palette in its order: drag a swatch, or focus it and press the arrow keys, to move it.
  let {
    onfocuscolour,
    onreplace,
  }: {
    onfocuscolour: (hex: Hex | undefined) => void;
    /** Asks the solver for another colour in that swatch's place. */
    onreplace: (id: number) => void;
  } = $props();

  let list = $state<HTMLOListElement>();
  let dragged = $state<number>();

  const swatches = $derived(editor.swatches);
  /** The average distance of the first n colours, by n - 1. */
  const averages = $derived(
    swatches.map((_, i) => averageDistance(swatches.slice(0, i + 1).map((s) => s.hex))),
  );

  function place(id: number, at: number): void {
    const from = swatches.findIndex((s) => s.id === id);
    const moved = swatches[from];
    if (moved === undefined || at === from || at < 0 || at >= swatches.length) return;
    editor.swatches = swatches.filter((s) => s !== moved).toSpliced(at, 0, moved);
  }

  // On the window, as moving the dragged element in the document would end its pointer capture.
  function drag(event: PointerEvent): void {
    if (dragged === undefined || list === undefined) return;
    const over = [...list.children].findIndex((item) => {
      const box = item.getBoundingClientRect();
      return (
        event.clientX >= box.left &&
        event.clientX < box.right &&
        event.clientY >= box.top &&
        event.clientY < box.bottom
      );
    });
    if (over >= 0) place(dragged, over);
  }

  async function press(event: KeyboardEvent, id: number, at: number): Promise<void> {
    const by = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
    if (by === undefined) return;
    event.preventDefault();
    const button = event.currentTarget;
    place(id, at + by);
    // Moving an element in the document drops its focus.
    await tick();
    if (button instanceof HTMLElement) button.focus();
  }

  const by = (value: (hex: Hex) => number) => (items: readonly Swatch[]) =>
    items.toSorted((a, b) => value(a.hex) - value(b.hex));
  const SORTS: readonly {
    readonly name: string;
    readonly sort: (items: readonly Swatch[]) => Swatch[];
  }[] = [
    { name: "average distance", sort: byAverageDistance },
    { name: "hue", sort: by((hex) => chroma(hex).hcl()[0] || 0) },
    { name: "chroma", sort: by((hex) => chroma(hex).hcl()[1]) },
    { name: "lightness", sort: by((hex) => chroma(hex).hcl()[2]) },
    {
      name: "random",
      sort: (items) =>
        items
          .map((item) => ({ item, key: Math.random() }))
          .toSorted((a, b) => a.key - b.key)
          .map(({ item }) => item),
    },
  ];
</script>

<svelte:window
  onpointermove={drag}
  onpointerup={() => (dragged = undefined)}
  onpointercancel={() => (dragged = undefined)}
/>

<div class="space-y-2">
  <ol bind:this={list} class="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
    {#each swatches as swatch, i (swatch.id)}
      {@const [h, c, l] = chroma(swatch.hex).hcl()}
      {@const average = averages[i] ?? 0}
      {@const rises = i > 1 && average > (averages[i - 1] ?? 0) + 1e-9}
      <li
        class="min-w-0 space-y-1.5 text-xs"
        onpointerenter={() => {
          onfocuscolour(swatch.hex);
        }}
        onpointerleave={() => {
          onfocuscolour(undefined);
        }}
      >
        <button
          type="button"
          class={[
            "flex h-24 w-full touch-none items-start justify-between p-2 text-left select-none",
            dragged === swatch.id
              ? "cursor-grabbing outline-2 outline-offset-2 outline-ink"
              : "cursor-grab",
          ]}
          style:background={swatch.hex}
          style:color={labelInk(swatch.hex)}
          aria-label="Colour {i + 1} of 7, {swatch.hex}: drag or use the arrow keys to move it"
          onpointerdown={(event) => {
            if (event.button === 0) dragged = swatch.id;
          }}
          onkeydown={(event) => press(event, swatch.id, i)}
        >
          <span class="text-base font-semibold">{i + 1}</span>
          <span aria-hidden="true">⠿</span>
        </button>
        <ColourField
          label="Colour {i + 1}"
          value={swatch.hex}
          onchange={(hex: Hex) => {
            editor.change(swatch.id, { hex });
          }}
        />
        <p class="tabular-nums">
          H {Number.isNaN(h) ? "–" : h.toFixed(0)} C {c.toFixed(0)} L {l.toFixed(0)}
        </p>
        <label class="flex w-fit cursor-pointer items-center gap-1.5">
          <input
            type="checkbox"
            class="accent-ink"
            checked={swatch.locked}
            onchange={(event) => {
              editor.change(swatch.id, { locked: event.currentTarget.checked });
            }}
          />
          Lock
        </label>
        <button
          type="button"
          class="cursor-pointer underline underline-offset-2"
          aria-haspopup="dialog"
          aria-label="Replace colour {i + 1}"
          onclick={() => {
            onreplace(swatch.id);
          }}>Replace…</button
        >
        <p class="border-t border-hairline pt-1.5 tabular-nums">
          {#if i === 0}
            Average ΔE so far
          {:else}
            <strong class="text-sm">{average.toFixed(1)}</strong>
            first {i + 1}{rises ? " ▲ rises" : ""}
          {/if}
        </p>
      </li>
    {/each}
  </ol>
  <p class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
    Sort by
    {#each SORTS as { name, sort } (name)}
      <button
        type="button"
        class="cursor-pointer underline underline-offset-2"
        onclick={() => (editor.swatches = sort(swatches))}>{name}</button
      >
    {/each}
    <!-- Not `disabled`, which would drop the focus at the last step. -->
    <button
      type="button"
      class={[
        "ml-auto underline underline-offset-2",
        editor.steps === 0 ? "cursor-default opacity-40" : "cursor-pointer",
      ]}
      aria-disabled={editor.steps === 0}
      onclick={() => editor.undo()}>Undo the last colour change</button
    >
  </p>
</div>
