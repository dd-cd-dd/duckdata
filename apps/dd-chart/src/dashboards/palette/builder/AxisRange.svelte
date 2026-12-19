<script lang="ts">
  // One axis of the colour space, as on iwanthue's page: a strip of the colours it runs through
  // between two handles, with the two ends as numbers beside it. The strip itself drags both ends.
  let {
    letter,
    name,
    limit,
    wraps = false,
    range,
    colourAt,
    mapped,
    onchange,
    onprobe,
  }: {
    letter: string;
    name: string;
    limit: number;
    /** A hue range may run through 0. */
    wraps?: boolean;
    range: readonly [min: number, max: number];
    /** The strip's colour at a value of this axis and, when `mapped`, a height from 0 to 1. */
    colourAt: (value: number, height: number) => string | undefined;
    /** Fill the whole strip in two dimensions, not just the range in one. */
    mapped: boolean;
    onchange: (range: readonly [min: number, max: number]) => void;
    /** The value under the pointer, or undefined when it leaves. */
    onprobe: (value: number | undefined) => void;
  } = $props();

  const WIDTH = 256;
  const HEIGHT = 28;
  /** The least width of a range that cannot wrap. */
  const GAP = 1;
  let canvas = $state<HTMLCanvasElement>();
  let grabbed = $state.raw<{ readonly x: number; readonly range: readonly [number, number] }>();

  const [min, max] = $derived(range);
  const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));

  function setEnd(end: "min" | "max", value: number): void {
    if (Number.isNaN(value)) return;
    if (wraps) {
      const v = clamp(value, 0, limit);
      onchange(end === "min" ? [v, max] : [min, v]);
    } else
      onchange(
        end === "min" ? [clamp(value, 0, max - GAP), max] : [min, clamp(value, min + GAP, limit)],
      );
  }

  function move(event: PointerEvent & { currentTarget: HTMLElement }): void {
    const box = event.currentTarget.getBoundingClientRect();
    onprobe(clamp(((event.clientX - box.left) / box.width) * limit, 0, limit));
    if (grabbed === undefined) return;
    const by = Math.round(((event.clientX - grabbed.x) / box.width) * limit);
    const [lo, hi] = grabbed.range;
    if (wraps) onchange([(lo + by + 2 * limit) % limit, (hi + by + 2 * limit) % limit]);
    else {
      const held = clamp(by, -lo, limit - hi);
      onchange([lo + held, hi + held]);
    }
  }

  $effect(() => {
    const context = canvas?.getContext("2d");
    if (!context) return;
    context.clearRect(0, 0, WIDTH, HEIGHT);
    const [w, h] = mapped ? [4, 2] : [1, HEIGHT];
    for (let x = 0; x < WIDTH; x += w) {
      const value = ((x + w / 2) / WIDTH) * limit;
      const inside = min < max ? value >= min && value <= max : value >= min || value <= max;
      if (!mapped && !inside) continue;
      for (let y = 0; y < HEIGHT; y += h) {
        const colour = colourAt(value, 1 - y / HEIGHT);
        if (colour === undefined) continue;
        context.fillStyle = colour;
        context.fillRect(x, y, w, h);
      }
    }
  });
</script>

{#snippet number(end: "min" | "max", value: number)}
  <input
    type="number"
    class="w-14 border border-(--rule) bg-transparent px-1 py-0.5 text-right tabular-nums"
    aria-label="{name}, {end === 'min' ? 'least' : 'greatest'}"
    min="0"
    max={limit}
    step="any"
    {value}
    onchange={(event) => {
      setEnd(end, event.currentTarget.valueAsNumber);
      // The end may have been clamped back to what it already was, which redraws nothing.
      event.currentTarget.valueAsNumber = end === "min" ? min : max;
    }}
  />
{/snippet}

<div class="flex items-center gap-2">
  <abbr class="w-3 font-semibold no-underline" title={name}>{letter}</abbr>
  {@render number("min", min)}
  <div
    class="relative h-7 min-w-0 flex-1 touch-none border-y border-(--rule)"
    role="presentation"
    onpointermove={move}
    onpointerleave={() => {
      if (grabbed === undefined) onprobe(undefined);
    }}
    onpointerdown={(event) => {
      // The handles are native inputs above the strip, and drag themselves.
      if (event.target instanceof HTMLInputElement || (wraps && max - min >= limit)) return;
      event.currentTarget.setPointerCapture(event.pointerId);
      grabbed = { x: event.clientX, range };
    }}
    onpointerup={() => (grabbed = undefined)}
    onpointercancel={() => (grabbed = undefined)}
  >
    <canvas
      bind:this={canvas}
      width={WIDTH}
      height={HEIGHT}
      class={["block h-full w-full", grabbed ? "cursor-grabbing" : "cursor-grab"]}
    ></canvas>
    {#each ["min", "max"] as const as end (end)}
      <input
        type="range"
        class={end}
        aria-label="{name}, {end === 'min' ? 'from' : 'to'}"
        min="0"
        max={limit}
        step="1"
        value={end === "min" ? min : max}
        oninput={(event) => {
          setEnd(end, event.currentTarget.valueAsNumber);
          event.currentTarget.valueAsNumber = end === "min" ? min : max;
        }}
      />
    {/each}
  </div>
  {@render number("max", max)}
</div>

<style>
  /* Two native sliders over one strip: only their handles take the pointer. Each input is one handle
     wider than the strip, so the handle's straight edge, not its middle, sits on the value. */
  input[type="range"] {
    --handle: 12px;
    appearance: none;
    position: absolute;
    top: 0;
    width: calc(100% + var(--handle));
    height: 100%;
    margin: 0;
    background: none;
    pointer-events: none;
  }
  input.max {
    left: calc(-1 * var(--handle));
  }
  input[type="range"]::-webkit-slider-thumb {
    appearance: none;
    pointer-events: auto;
    width: var(--handle);
    height: 28px;
    background: var(--ink);
    clip-path: polygon(0 0, 100% 50%, 0 100%);
    cursor: ew-resize;
  }
  input[type="range"]::-moz-range-thumb {
    pointer-events: auto;
    width: var(--handle);
    height: 28px;
    border: 0;
    border-radius: 0;
    background: var(--ink);
    clip-path: polygon(0 0, 100% 50%, 0 100%);
    cursor: ew-resize;
  }
  input.max::-webkit-slider-thumb {
    clip-path: polygon(100% 0, 0 50%, 100% 100%);
  }
  input.max::-moz-range-thumb {
    clip-path: polygon(100% 0, 0 50%, 100% 100%);
  }
  input[type="range"]:focus-visible {
    outline: 2px solid var(--ink);
    outline-offset: 2px;
  }
</style>
