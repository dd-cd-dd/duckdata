<script lang="ts">
  import { parseHex, type Hex } from "../../palette/colour";

  // A colour as a native picker and as text, which takes any CSS colour.
  let {
    label,
    value,
    onchange,
    picker = true,
  }: {
    label: string;
    value: Hex;
    onchange: (hex: Hex) => void;
    picker?: boolean;
  } = $props();

  function set(text: string): void {
    const hex = parseHex(text.trim());
    if (hex !== undefined && hex !== value) onchange(hex);
  }
</script>

<span class="inline-flex items-center gap-1">
  {#if picker}
    <input
      type="color"
      class="h-7 w-9 cursor-pointer border border-(--rule) bg-transparent p-0.5"
      aria-label="{label}, picker"
      {value}
      oninput={(event) => {
        set(event.currentTarget.value);
      }}
    />
  {/if}
  <input
    type="text"
    class="w-20 border border-(--rule) bg-transparent px-1 py-0.5 font-mono text-xs"
    aria-label="{label}, hex"
    spellcheck="false"
    {value}
    onchange={(event) => {
      set(event.currentTarget.value);
      event.currentTarget.value = value;
    }}
  />
</span>
