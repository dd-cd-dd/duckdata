<script lang="ts">
  // A number as a slider and as a field, which take the same range.
  let {
    name,
    unit,
    value,
    min = 0,
    max,
    step = 1,
    strip,
    set,
  }: {
    name: string;
    /** "" for a plain number. */
    unit: string;
    /** Undefined while there is none, as for the hue of a grey. */
    value: number | undefined;
    min?: number;
    max: number;
    step?: number;
    strip?: string;
    set: (value: number) => void;
  } = $props();

  const digits = $derived(step < 1 ? 1 : 0);
  const shown = $derived(value?.toFixed(digits) ?? "");
</script>

<div class="space-y-1">
  <div class="flex items-center justify-between gap-3">
    <span>{name}</span>
    <span class="flex shrink-0 items-center gap-1">
      <input
        type="number"
        class="w-14 border border-axis bg-transparent px-1 py-0.5 text-right tabular-nums"
        aria-label={unit === "" ? name : `${name}, ${unit}`}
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
    class="block w-full cursor-pointer accent-ink"
    aria-label={name}
    aria-valuetext={shown === "" ? "none" : `${shown} ${unit}`.trim()}
    {min}
    {max}
    {step}
    value={value ?? min}
    oninput={(event) => {
      set(event.currentTarget.valueAsNumber);
    }}
  />
</div>
